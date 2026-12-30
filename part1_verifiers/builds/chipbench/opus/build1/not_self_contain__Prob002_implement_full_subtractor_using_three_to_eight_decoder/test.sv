`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic A;
    logic B;
    logic Ci;
    wire  D_ref;
    wire  D_dut;
    wire  Co_ref;
    wire  Co_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_D = 0, errt_D = 0;
    integer err_Co = 0, errt_Co = 0;

    RefModule  good1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref) );

    TopModule  top_module1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (D_ref !== (D_ref ^ D_dut ^ D_ref)) begin   // reference X bits = don't care
                if (err_D == 0) errt_D = $time;
                err_D = err_D + 1;
                bad = 1'b1;
            end
            if (Co_ref !== (Co_ref ^ Co_dut ^ Co_ref)) begin   // reference X bits = don't care
                if (err_Co == 0) errt_Co = $time;
                err_Co = err_Co + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i;
        A = 0; B = 0; Ci = 0;
        repeat (8) for (i = 0; i < 8; i = i + 1) begin @(negedge clk); {A, B, Ci} = i; end
        repeat (200) begin @(negedge clk); {A, B, Ci} = $urandom; end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", err_D, errt_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (err_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", err_Co, errt_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
