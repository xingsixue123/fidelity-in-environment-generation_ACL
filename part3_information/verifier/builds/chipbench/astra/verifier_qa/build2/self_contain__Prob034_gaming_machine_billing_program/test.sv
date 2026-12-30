`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic [9:0] money = 0;
logic set = 0;
logic boost = 0;
wire [9:0] remain_ref;
wire [9:0] remain_dut;
wire yellow_ref;
wire yellow_dut;
wire red_ref;
wire red_dut;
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
RefModule reference(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(10, remain_ref, remain_dut)) || (!same(1, yellow_ref, yellow_dut)) || (!same(1, red_ref, red_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk); #2; rst_n=1;
    
for(i=0;i<20;i=i+1) begin step; set=1; money=i; boost=i%2; step; set=0; repeat(25) step; end
step; set=1; money=1023; repeat(5) step; set=0;
repeat(1800) begin step; money=random_word(); set=(random_word()%3==0); boost=random_word(); end
step; #1; rst_n=0; #1; check; repeat(2) step; rst_n=1; repeat(20) step;

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

