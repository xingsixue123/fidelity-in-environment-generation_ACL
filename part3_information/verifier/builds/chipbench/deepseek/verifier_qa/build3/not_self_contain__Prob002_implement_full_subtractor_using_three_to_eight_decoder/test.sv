`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg A, B, Ci;
    wire D_ref, Co_ref, D_dut, Co_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule d(.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (D_ref !== D_dut) errors = errors + 1;
            if (Co_ref !== Co_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        A = 0; B = 0; Ci = 0;
        for (i = 0; i < 8; i = i + 1) begin
            @(negedge clk);
            {A, B, Ci} = i[2:0];
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
