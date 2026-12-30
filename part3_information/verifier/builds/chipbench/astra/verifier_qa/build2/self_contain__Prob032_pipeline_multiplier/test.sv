`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic [3:0] mul_a = 0;
logic [3:0] mul_b = 0;
wire [7:0] mul_out_ref;
wire [7:0] mul_out_dut;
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
RefModule reference(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(8, mul_out_ref, mul_out_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk); #2; rst_n=1;
    
for(i=0;i<256;i=i+1) begin step; {mul_a,mul_b}=i; end
repeat(400) begin step; mul_a=random_word(); mul_b=random_word(); end
step; mul_a=0; mul_b=0; step; #1; rst_n=0; #1; check; repeat(2) step; rst_n=1; repeat(10) step;

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

