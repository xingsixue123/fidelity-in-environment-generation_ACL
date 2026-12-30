`timescale 1ns/1ps
module tb;
    reg [7:0] A;
    wire [15:0] B_r, B_d;
    integer errors = 0, samples = 0, i;
    RefModule refmod(.A(A), .B(B_r));
    TopModule dut(.A(A), .B(B_d));
    task check; begin
        samples = samples + 1;
        if (B_d !== B_r) begin
            if (errors < 5) $display("MISMATCH at %0t: A=%h ref=%h dut=%h", $time, A, B_r, B_d);
            errors = errors + 1;
        end
    end endtask
    initial begin
        A = 0;
        for (i = 0; i < 256; i = i + 1) begin A = i; #1; check; end
        for (i = 0; i < 1000; i = i + 1) begin A = $urandom; #1; check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
