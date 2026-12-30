`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg [9:0] money;
reg set;
reg boost;
wire [9:0] remain_ref, remain_dut;
wire yellow_ref, yellow_dut;
wire red_ref, red_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .money(money),
    .set(set),
    .boost(boost),
    .remain(remain_ref),
    .yellow(yellow_ref),
    .red(red_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .money(money),
    .set(set),
    .boost(boost),
    .remain(remain_dut),
    .yellow(yellow_dut),
    .red(red_dut)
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
    if ((remain_dut !== remain_ref) ||
        (yellow_dut !== yellow_ref) ||
        (red_dut !== red_ref)) begin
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
  rst_n=1; money=0; set=0; boost=0;
 #1;
reset_dut();
for(i=0;i<22;i=i+1)begin reset_dut();set=1;money=i;boost=i%2;tick();set=0;repeat(25)tick();end
for(i=0;i<1000;i=i+1)begin set=rnd()%7==0;money=rnd();boost=rnd();tick();end
reset_dut();money=1023;set=1;tick();money=2;tick();set=0;repeat(12)tick();
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
