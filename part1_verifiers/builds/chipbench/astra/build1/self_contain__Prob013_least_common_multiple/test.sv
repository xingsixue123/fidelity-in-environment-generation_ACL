`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst_n = '0;
reg [8-1:0] A = '0;
reg [8-1:0] B = '0;
reg vld_in = '0;
wire [16-1:0] lcm_out_ref, lcm_out_dut;
wire [8-1:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
RefModule reference (
    .clk(clk),
    .rst_n(rst_n),
    .A(A),
    .B(B),
    .vld_in(vld_in),
    .lcm_out(lcm_out_ref),
    .mcd_out(mcd_out_ref),
    .vld_out(vld_out_ref)
);
TopModule candidate (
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
reg enabled=0, done=0;
integer i,j,k;
reg [31:0] rng=32'hc0ffee31;
function [31:0] rnd;
    input dummy;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        rnd=rng;
    end
endfunction
// Compare after delta-cycle and nonblocking updates have settled.
task check;
    begin
        if(enabled) begin
            samples=samples+1;
if(!rst_n) begin
 if(vld_out_dut!==1'b0) errors=errors+1;
 prev_dut_valid=0;
end else if(clk) begin
 if(pending) age=age+1;
 if(vld_out_dut!==1'b0 && vld_out_dut!==1'b1) errors=errors+1;
 if(vld_out_dut===1'b1) begin
  if(!pending || got_dut || prev_dut_valid || age<2) errors=errors+1;
  got_dut=1; saved_dut={lcm_out_dut,mcd_out_dut};
 end
 if(vld_out_ref===1'b1 && pending) begin got_ref=1; saved_ref={lcm_out_ref,mcd_out_ref}; end
 prev_dut_valid=vld_out_dut;
end
        end
    end
endtask
task tick;
    begin
        #1; check(); #3; clk=1; #1; check();
        #4; clk=0; #1; check();
    end
endtask
reg pending=0,got_ref=0,got_dut=0,prev_dut_valid=0;
reg [23:0] saved_ref,saved_dut;
integer age=0,limit;
task transact(input [7:0] a,input [7:0] b);
begin
 A=a; B=b; vld_in=1; pending=1; got_ref=0; got_dut=0; age=0; tick(); vld_in=0;
 limit=0;
 while((!got_ref || !got_dut) && limit<600) begin tick(); limit=limit+1; end
 if(!got_ref || !got_dut) errors=errors+1;
 if(got_ref && got_dut && saved_ref!==saved_dut) errors=errors+1;
 pending=0; tick(); tick();
end endtask
initial begin
rst_n=0; repeat(2) tick(); enabled=1; #1; check(); rst_n=1;

transact(1,1); transact(255,255); transact(255,1); transact(1,255); transact(254,255);
for(i=1;i<=32;i=i+1) for(j=1;j<=32;j=j+1) transact(i,j);
for(i=0;i<250;i=i+1) transact((rnd(0)%255)+1,(rnd(0)%255)+1);
// Cancel pending arithmetic with asynchronous reset, then restart cleanly.
A=255; B=1; vld_in=1; pending=1; got_ref=0; got_dut=0; age=0; tick(); vld_in=0; repeat(5) tick();
rst_n=0; pending=0; #1; check(); tick(); rst_n=1; transact(21,14);

done=1; $finish;
end
initial begin
    #100000000; $display("TIMEOUT"); $finish;
end
final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
end
endmodule
