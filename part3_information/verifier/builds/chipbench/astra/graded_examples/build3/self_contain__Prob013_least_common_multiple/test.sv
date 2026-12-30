`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg [7:0] A;
reg [7:0] B;
reg vld_in;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .A(A),
    .B(B),
    .vld_in(vld_in),
    .lcm_out(lcm_out_ref),
    .mcd_out(mcd_out_ref),
    .vld_out(vld_out_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .A(A),
    .B(B),
    .vld_in(vld_in),
    .lcm_out(lcm_out_dut),
    .mcd_out(mcd_out_dut),
    .vld_out(vld_out_dut)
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
    if ((!rst_n || vld_out_ref) && (lcm_out_dut !== lcm_out_ref) ||
        (!rst_n || vld_out_ref) && (mcd_out_dut !== mcd_out_ref) ||
        (vld_out_dut !== vld_out_ref)) begin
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

task transaction(input [7:0] aa,bb);
 integer n;
 begin
 A=aa;B=bb;vld_in=1;tick();vld_in=0;
 n=0;
 while(vld_out_ref!==1'b1&&n<270)begin A=rnd();B=rnd();tick();n=n+1;end
 if(n==270)begin errors=errors+1;$display("Reference completion bound exceeded");end
 tick();
 end
endtask

integer i,j,k;
initial begin
  #1;
  rst_n=1; A=0; B=0; vld_in=0;
 #1;
reset_dut();
for(i=0;i<16;i=i+1)for(j=0;j<16;j=j+1) transaction(i,j);
transaction(255,1);transaction(1,255);transaction(255,254);transaction(128,255);transaction(255,255);
for(i=0;i<160;i=i+1)transaction(rnd(),rnd());
A=255;B=1;vld_in=1;tick();vld_in=0;repeat(10)tick();reset_dut();transaction(35,49);
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
