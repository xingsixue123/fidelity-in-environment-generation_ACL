`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg pass_request;
wire [7:0] clock_ref, clock_dut;
wire red_ref, red_dut;
wire yellow_ref, yellow_dut;
wire green_ref, green_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .pass_request(pass_request),
    .clock(clock_ref),
    .red(red_ref),
    .yellow(yellow_ref),
    .green(green_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .pass_request(pass_request),
    .clock(clock_dut),
    .red(red_dut),
    .yellow(yellow_dut),
    .green(green_dut)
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
    if ((clock_dut !== clock_ref) ||
        (red_dut !== red_ref) ||
        (yellow_dut !== yellow_ref) ||
        (green_dut !== green_ref)) begin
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
  rst_n=1; pass_request=0;
 #1;
reset_dut();
repeat(240)tick();
for(i=0;i<60;i=i+1)begin
 reset_dut();pass_request=0;
 repeat(13+i)tick();pass_request=1;tick();pass_request=0;repeat(85)tick();
end
for(i=0;i<1200;i=i+1)begin pass_request=rnd()%13==0;tick();end
pass_request=1;reset_dut();repeat(160)tick();
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
