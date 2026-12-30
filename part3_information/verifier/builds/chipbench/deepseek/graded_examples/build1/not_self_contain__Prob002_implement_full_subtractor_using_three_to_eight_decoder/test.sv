`timescale 1ns/1ps
module tb;
    reg A, B, Ci;
    wire D_r, Co_r, D_d, Co_d;
    integer errors = 0, samples = 0, i;
    RefModule refmod(.A(A), .B(B), .Ci(Ci), .D(D_r), .Co(Co_r));
    TopModule dut(.A(A), .B(B), .Ci(Ci), .D(D_d), .Co(Co_d));
    task check; begin
        samples = samples + 1;
        if ({D_d,Co_d} !== {D_r,Co_r}) begin
            if (errors < 5) $display("MISMATCH at %0t: A=%b B=%b Ci=%b ref=%b/%b dut=%b/%b", $time,A,B,Ci,D_r,Co_r,D_d,Co_d);
            errors = errors + 1;
        end
    end endtask
    initial begin
        for (i=0; i<8; i=i+1) begin {A,B,Ci}=i[2:0]; #1; check; end
        for (i=0; i<100; i=i+1) begin {A,B,Ci}=$urandom; #1; check; end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
