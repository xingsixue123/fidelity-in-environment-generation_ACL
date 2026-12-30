`timescale 1ns/1ps
module tb;
logic A = 0;
logic B = 0;
logic Ci = 0;
wire D_ref;
wire D_dut;
wire Co_ref;
wire Co_dut;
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
RefModule reference(.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
TopModule dut(.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));



task check;
    begin
        samples=samples+1;
        if ((!same(1, D_ref, D_dut)) || (!same(1, Co_ref, Co_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask

task step; begin #2; check; end endtask

initial begin
    
    
    for(i=0;i<8;i=i+1) begin {A,B,Ci}=i; step; end
    $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

