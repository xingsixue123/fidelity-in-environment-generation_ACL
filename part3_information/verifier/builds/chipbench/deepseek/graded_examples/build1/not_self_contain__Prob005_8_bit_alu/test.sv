`timescale 1ns/1ps
module tb;
    reg [7:0] in_A, in_B;
    reg [1:0] in_operation;
    wire [7:0] ref_out, dut_out;
    integer errors = 0, samples = 0, i;
    RefModule refmod(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(ref_out));
    TopModule dut(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(dut_out));
    task check; begin
        samples = samples + 1;
        if (dut_out !== ref_out) begin
            if (errors < 5) $display("MISMATCH at %0t: op=%b A=%h B=%h ref=%h dut=%h", $time,in_operation,in_A,in_B,ref_out,dut_out);
            errors = errors + 1;
        end
    end endtask
    initial begin
        in_A=0; in_B=0; in_operation=0;
        for (i=0; i<4; i=i+1) begin in_operation=i; in_A=8'hff; in_B=8'h01; #1; check; end
        for (i=0; i<5000; i=i+1) begin in_A=$urandom; in_B=$urandom; in_operation=$urandom; #1; check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
