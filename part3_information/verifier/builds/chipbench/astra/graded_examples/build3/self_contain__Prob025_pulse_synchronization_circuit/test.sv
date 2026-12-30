`timescale 1ns/1ps
module tb;
reg clk_fast = 0;
reg clk_slow = 0;
reg rst_n;
reg data_in;
wire data_out_ref, data_out_dut;
RefModule reference(
    .clk_fast(clk_fast),
    .clk_slow(clk_slow),
    .rst_n(rst_n),
    .data_in(data_in),
    .data_out(data_out_ref)
);
TopModule candidate(
    .clk_fast(clk_fast),
    .clk_slow(clk_slow),
    .rst_n(rst_n),
    .data_in(data_in),
    .data_out(data_out_dut)
);
integer errors=0, samples=0;
reg checking=1;
reg [31:0] rng=32'hc0ffee37;
function automatic [31:0] rnd;
  begin
    rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng;
  end
endfunction
task check;
  begin
    if(checking) begin
    samples=samples+1;
    if ((data_out_dut !== data_out_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

always #5 clk_fast=~clk_fast;
initial begin #3;forever #50 clk_slow=~clk_slow;end
always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow)begin #1;if($time>2)check();end

integer i,j,k;
initial begin
  #1;
  rst_n=0; data_in=0;
 #1;

rst_n=0;#24;rst_n=1;
for(i=0;i<80;i=i+1)begin
 repeat(40+(rnd()%20))@(negedge clk_fast);
 #1;data_in=1;@(negedge clk_fast);#1;data_in=0;
end
// Level sampling: an even number of fast edges cancels the toggle; odd survives.
for(i=1;i<=5;i=i+1)begin
 repeat(5)@(negedge clk_slow);#1;data_in=1;repeat(i)@(negedge clk_fast);#1;data_in=0;
end
repeat(5)@(negedge clk_slow);#2;rst_n=0;#2;check();#23;rst_n=1;
repeat(8)@(negedge clk_slow);
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
