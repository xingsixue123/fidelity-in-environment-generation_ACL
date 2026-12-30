`timescale 1ns/1ps
module tb;
    reg [3:0] A_in, B_in;
    reg C_1;
    wire [3:0] S_r, S_d;
    wire CO_r, CO_d;
    integer errors = 0, samples = 0, i;

    RefModule refmod(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_r), .CO(CO_r));
    TopModule dut(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_d), .CO(CO_d));

    task check;
        begin
            samples = samples + 1;
            if ({S_d,CO_d} !== {S_r,CO_r}) begin
                if (errors < 5) $display("MISMATCH at %0t: A=%b B=%b C=%b ref=%b/%b dut=%b/%b", $time, A_in,B_in,C_1,S_r,CO_r,S_d,CO_d);
                errors = errors + 1;
            end
        end
    endtask

    initial begin
        for (i = 0; i < 512; i = i + 1) begin
            {A_in, B_in, C_1} = i[8:0]; #1; check;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
