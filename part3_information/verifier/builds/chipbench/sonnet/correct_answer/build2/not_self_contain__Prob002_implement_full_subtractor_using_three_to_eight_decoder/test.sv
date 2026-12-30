`timescale 1ns/1ps
// Testbench: combinational full subtractor. All 8 input combinations are applied, including every ordered pair of
// consecutive combinations (so glitch-free settling to the right value after any input transition is checked).
// Per cycle (relative to posedge): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg A, B, Ci;
    wire D_r, Co_r, D_d, Co_d;

    RefModule ref_i (.A(A), .B(B), .Ci(Ci), .D(D_r), .Co(Co_r));
    TopModule dut_i (.A(A), .B(B), .Ci(Ci), .D(D_d), .Co(Co_d));

    integer errors  = 0;
    integer samples = 0;

    task automatic check;
        begin
            samples = samples + 1;
            if ({D_r, Co_r} !== {D_d, Co_d}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t A=%b B=%b Ci=%b ref D=%b Co=%b dut D=%b Co=%b", $time, A, B, Ci, D_r, Co_r, D_d, Co_d);
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    task automatic apply(input [2:0] v);
        begin
            @(posedge clk); #3;
            {A, B, Ci} = v;
        end
    endtask

    integer i, j, k;
    reg [31:0] rs = 32'h1F83D9AB;
    initial begin
        // inputs start as X and get their first value at t=1, so that any `always @(*)` block is triggered at least once
        #1; A = 1'b0; B = 1'b0; Ci = 1'b0;
        for (k = 0; k < 3; k = k + 1)
            for (i = 0; i < 8; i = i + 1)
                for (j = 0; j < 8; j = j + 1) begin
                    apply(i[2:0]); apply(j[2:0]);
                end
        for (i = 7; i >= 0; i = i - 1) apply(i[2:0]);
        for (i = 0; i < 8; i = i + 1) apply(i[2:0]);
        for (i = 0; i < 1500; i = i + 1) begin
            rs = rs ^ (rs << 13); rs = rs ^ (rs >> 17); rs = rs ^ (rs << 5);
            apply(rs[2:0]);
        end
        @(posedge clk); #3;
        @(posedge clk); #3;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
