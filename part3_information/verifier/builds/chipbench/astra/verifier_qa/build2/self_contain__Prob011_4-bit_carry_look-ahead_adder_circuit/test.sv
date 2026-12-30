`timescale 1ns/1ps
module tb;
logic [3:0] A_in = 0;
logic [3:0] B_in = 0;
logic C_1 = 0;
wire [3:0] S_ref;
wire [3:0] S_dut;
wire CO_ref;
wire CO_dut;
integer errors=0, samples=0;
integer i,j,k;
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
TopModule dut(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));



task check;
    begin
        samples=samples+1;
        if ((!same(4, S_ref, S_dut)) || (!same(1, CO_ref, CO_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask

task step; begin #2; check; end endtask

initial begin
    
    
    for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i; step; end
    $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

