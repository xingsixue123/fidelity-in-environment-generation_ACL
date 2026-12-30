`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic [7:0] A;
    wire  [15:0] B_ref;
    wire  [15:0] B_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_B = 0, errt_B = 0;

    RefModule  good1 (
        .A(A),
        .B(B_ref) );

    TopModule  top_module1 (
        .A(A),
        .B(B_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (B_ref !== (B_ref ^ B_dut ^ B_ref)) begin   // reference X bits = don't care
                if (err_B == 0) errt_B = $time;
                err_B = err_B + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i;
        A = 0;
        for (i = 0; i < 256; i = i + 1) begin @(negedge clk); A = i; end
        repeat (256) begin @(negedge clk); A = $urandom; end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", err_B, errt_B);
        else $display("Hint: Output '%s' has no mismatches.", "B");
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
