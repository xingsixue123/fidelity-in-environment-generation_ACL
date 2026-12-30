`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst;
reg d1;
reg d2;
reg sel;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;
RefModule reference(
    .clk(clk),
    .rst(rst),
    .d1(d1),
    .d2(d2),
    .sel(sel),
    .out1(out1_ref),
    .out2(out2_ref),
    .out3(out3_ref)
);
TopModule candidate(
    .clk(clk),
    .rst(rst),
    .d1(d1),
    .d2(d2),
    .sel(sel),
    .out1(out1_dut),
    .out2(out2_dut),
    .out3(out3_dut)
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
    if ((out1_dut !== out1_ref) ||
        (out2_dut !== out2_ref) ||
        (out3_dut !== out3_ref)) begin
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
  rst=1; d1=0; d2=0; sel=0;
 #1;
reset_dut();
for(i=0;i<2;i=i+1) begin sel=i;reset_dut();
 d1=1;d2=0;repeat(20)tick();d1=0;d2=1;repeat(20)tick();d1=1;repeat(20)tick();
end
for(i=0;i<1600;i=i+1)begin d1=rnd()%4==0;d2=rnd()%3==0;sel=rnd();tick();if(i%131==0)reset_dut();end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
