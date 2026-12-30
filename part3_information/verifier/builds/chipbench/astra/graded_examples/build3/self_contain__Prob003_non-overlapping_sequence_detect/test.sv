`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg data;
wire match_ref, match_dut;
wire not_match_ref, not_match_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .data(data),
    .match(match_ref),
    .not_match(not_match_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .data(data),
    .match(match_dut),
    .not_match(not_match_dut)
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
    if ((match_dut !== match_ref) ||
        (not_match_dut !== not_match_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask
// Inputs change with the clock low; sample both before and after active edges.
task tick;
  begin
    #2; check(); #2; clk=1; #1; check();
    #4; clk=0; #1; check();
  end
endtask
task reset_dut;
  begin
    
    rst_n=0; #1; check();
    repeat (2) tick(); checking=1; check();
    rst_n=1; #1; check();
  end
endtask

integer i,j,k;
initial begin
  #1;
  rst_n=1; data=0;
 #1;
reset_dut();
for(i=0;i<256;i=i+1) begin
 for(j=5;j>=0;j=j-1) begin data=((i%3==0)?6'b011100:i)>>j; tick(); end
end
for(i=0;i<6;i=i+1) begin reset_dut(); repeat(i) begin data=rnd(); tick(); end reset_dut(); for(j=5;j>=0;j=j-1) begin data=6'b011100>>j; tick(); end end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
