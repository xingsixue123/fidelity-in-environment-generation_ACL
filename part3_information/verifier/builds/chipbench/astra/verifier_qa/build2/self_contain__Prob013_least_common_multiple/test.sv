`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic [7:0] A = 0;
logic [7:0] B = 0;
logic vld_in = 0;
wire [15:0] lcm_out_ref;
wire [15:0] lcm_out_dut;
wire [7:0] mcd_out_ref;
wire [7:0] mcd_out_dut;
wire vld_out_ref;
wire vld_out_dut;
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
RefModule reference(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if (((vld_out_ref === 1'b1) && (!same(16, lcm_out_ref, lcm_out_dut))) || ((vld_out_ref === 1'b1) && (!same(8, mcd_out_ref, mcd_out_dut))) || (!same(1, vld_out_ref, vld_out_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask
task request(input [7:0] a,b,input integer wait_cycles); begin step; A=a; B=b; vld_in=1; step; vld_in=0; repeat(wait_cycles) step; end endtask
initial begin
    
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk); #2; rst_n=1;
    
request(1,1,4); request(12,18,8); request(13,17,35); request(252,168,8);
request(255,255,5); request(7,35,12); request(128,64,7); request(99,121,25);
// This final long request remains busy through the rest of the test.
request(255,1,4);
request(12,20,5); request(0,13,5); request(3,7,5); request(9,9,5);
repeat(100) begin step; A=random_word(); B=random_word(); vld_in=random_word(); end

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

