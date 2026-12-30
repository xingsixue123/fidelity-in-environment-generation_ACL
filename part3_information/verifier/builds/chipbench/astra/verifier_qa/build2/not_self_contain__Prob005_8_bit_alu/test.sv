`timescale 1ns/1ps
module tb;
logic [7:0] in_A = 0;
logic [7:0] in_B = 0;
logic [1:0] in_operation = 0;
wire [7:0] out_c_ref;
wire [7:0] out_c_dut;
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
RefModule reference(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
TopModule dut(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));



task check;
    begin
        samples=samples+1;
        if ((!same(8, out_c_ref, out_c_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask

task step; begin #2; check; end endtask

initial begin
    
    
    
for(i=0;i<256;i=i+1) for(j=0;j<256;j=j+1) for(k=0;k<4;k=k+1) begin
 in_A=i; in_B=j; in_operation=k; step;
end

    $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

