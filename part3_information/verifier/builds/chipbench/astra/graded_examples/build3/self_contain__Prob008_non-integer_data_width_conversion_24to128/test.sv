`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg valid_in;
reg [23:0] data_in;
wire valid_out_ref, valid_out_dut;
wire [127:0] data_out_ref, data_out_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .valid_in(valid_in),
    .data_in(data_in),
    .valid_out(valid_out_ref),
    .data_out(data_out_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .valid_in(valid_in),
    .data_in(data_in),
    .valid_out(valid_out_dut),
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
    if ((valid_out_dut !== valid_out_ref) ||
        (data_out_dut !== data_out_ref)) begin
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
  rst_n=1; valid_in=0; data_in=0;
 #1;
reset_dut();
valid_in=1; for(i=0;i<160;i=i+1)begin data_in=rnd();tick();end
for(i=0;i<1800;i=i+1)begin valid_in=(rnd()%3!=0);data_in=rnd();tick();if(i%149==0)reset_dut();end
valid_in=0;repeat(12)tick();
for(i=0;i<17;i=i+1)begin reset_dut();valid_in=1;repeat(i)begin data_in=rnd();tick();end valid_in=0;repeat(2)tick();end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
