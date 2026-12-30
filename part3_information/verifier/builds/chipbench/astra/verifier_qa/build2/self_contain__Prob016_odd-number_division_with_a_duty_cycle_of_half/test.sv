`timescale 1ns/1ps
module tb;
logic clk_in = 0;
logic rst = 0;
wire clk_out7_ref;
wire clk_out7_dut;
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
RefModule reference(.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
TopModule dut(.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));


always #5 clk_in=~clk_in;
task check;
    begin
        samples=samples+1;
        if ((!same(1, clk_out7_ref, clk_out7_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk_in or negedge clk_in) begin #1; check; end
task step; begin @(negedge clk_in); #2; end endtask

initial begin
    
    rst=1; #1; rst=0; #1; check; repeat(3) @(negedge clk_in); #2; rst=1;
    repeat(150) step; step; #1; rst=0; #1; check; repeat(2) step; rst=1; repeat(150) step;
    @(posedge clk_in); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

