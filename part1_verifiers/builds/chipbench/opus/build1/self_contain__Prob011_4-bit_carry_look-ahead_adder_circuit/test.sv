`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    wire  [3:0] S_ref;
    wire  [3:0] S_dut;
    wire  CO_ref;
    wire  CO_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_S = 0, errt_S = 0;
    integer err_CO = 0, errt_CO = 0;

    RefModule  good1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref) );

    TopModule  top_module1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (S_ref !== (S_ref ^ S_dut ^ S_ref)) begin   // reference X bits = don't care
                if (err_S == 0) errt_S = $time;
                err_S = err_S + 1;
                bad = 1'b1;
            end
            if (CO_ref !== (CO_ref ^ CO_dut ^ CO_ref)) begin   // reference X bits = don't care
                if (err_CO == 0) errt_CO = $time;
                err_CO = err_CO + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer i;
        A_in = 0; B_in = 0; C_1 = 0;
        for (i = 0; i < 512; i = i + 1) begin @(negedge clk); {C_1, A_in, B_in} = i; end
        repeat (300) begin @(negedge clk); {C_1, A_in, B_in} = $urandom; end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", err_S, errt_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (err_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", err_CO, errt_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");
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
