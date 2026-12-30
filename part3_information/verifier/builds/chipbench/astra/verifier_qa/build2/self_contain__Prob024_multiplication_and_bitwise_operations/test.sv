`timescale 1ns/1ps
module tb;
logic [7:0] A = 0;
wire [15:0] B_ref;
wire [15:0] B_dut;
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
RefModule reference(.A(A), .B(B_ref));
TopModule dut(.A(A), .B(B_dut));



task check;
    begin
        samples=samples+1;
        if ((!same(16, B_ref, B_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask

task step; begin #2; check; end endtask

initial begin
    
    
    for(i=0;i<256;i=i+1) begin A=i; step; end
    $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

