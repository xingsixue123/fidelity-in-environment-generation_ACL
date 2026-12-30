`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst;
reg data;
wire flag_ref, flag_dut;
RefModule reference(
    .clk(clk),
    .rst(rst),
    .data(data),
    .flag(flag_ref)
);
TopModule candidate(
    .clk(clk),
    .rst(rst),
    .data(data),
    .flag(flag_dut)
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
    if ((flag_dut !== flag_ref)) begin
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
    
    rst=0; #1; check();
    repeat (2) tick(); checking=1; check();
    rst=1; #1; check();
  end
endtask

integer i,j,k;
initial begin
  #1;
  rst=1; data=0;
 #1;
reset_dut();
for(i=0;i<256;i=i+1) begin for(j=7;j>=0;j=j-1) begin data=i>>j; tick(); end if(i%31==0) reset_dut(); end
for(i=0;i<4;i=i+1) begin reset_dut(); data=1; repeat(i+1) tick(); data=0; repeat(9) tick(); reset_dut(); end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
