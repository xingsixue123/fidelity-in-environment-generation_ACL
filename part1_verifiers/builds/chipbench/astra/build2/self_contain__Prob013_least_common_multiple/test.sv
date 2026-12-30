`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n = 0;
reg [7:0] A = 0;
reg [7:0] B = 0;
reg vld_in = 0;
wire [15:0] lcm_out_ref;
wire [15:0] lcm_out_dut;
wire [7:0] mcd_out_ref;
wire [7:0] mcd_out_dut;
wire vld_out_ref;
wire vld_out_dut;
RefModule oracle(
    .clk(clk),
    .rst_n(rst_n),
    .A(A),
    .B(B),
    .vld_in(vld_in),
    .lcm_out(lcm_out_ref),
    .mcd_out(mcd_out_ref),
    .vld_out(vld_out_ref)
);
TopModule dut(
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
bit checking=0, completed=0;
integer i,j,k,t;
reg [31:0] rng=32'h72a40d19;
function [31:0] rnd;
 begin rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng; end
endfunction
function [31:0] edgeval(input integer x);
 begin case(x%10)
 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;
 4:edgeval=32'h7fffffff;5:edgeval=32'haaaaaaaa;6:edgeval=32'h55555555;
 7:edgeval=31;8:edgeval=32;default:edgeval=32'hffffffe0; endcase end
endfunction
task check;
 reg bad;
 begin if(checking) begin
 bad=0; samples=samples+1;
 if(!rst_n && vld_out_dut!==0)bad=1;
if(vld_out_dut!==0 && vld_out_dut!==1)bad=1;
 if(bad) errors=errors+1;
 end end
endtask

task tick; begin
 #2; check(); #3; clk=1; #1; check(); #4; clk=0; #1; check();
end endtask
task reset_again; begin
 // Entire reset pulse is between clock edges: catches a synchronous-only state reset.
 rst_n=0; #1; check(); rst_n=1; #1; check(); tick(); tick();
end endtask

task run_pair(input [7:0] av,input [7:0] bv);
integer cycles;reg seen_dut,seen_ref;reg [15:0] dl,rl;reg [7:0] dg,rg;
begin
 A=av;B=bv;vld_in=1;tick();vld_in=0;seen_dut=0;seen_ref=0;
 if(vld_out_dut===1)begin errors=errors+1; $display("Premature completion");end
 cycles=0;
 while(!(seen_dut && seen_ref) && cycles<2048)begin
 tick();cycles=cycles+1;
 if(vld_out_dut===1)begin if(seen_dut)errors=errors+1;seen_dut=1;dl=lcm_out_dut;dg=mcd_out_dut;end
 if(vld_out_ref===1)begin seen_ref=1;rl=lcm_out_ref;rg=mcd_out_ref;end
 end
 samples=samples+1;
 if(!seen_dut || !seen_ref || dl!==rl || dg!==rg)begin errors=errors+1;if(errors<8)$display("GCD/LCM failed A=%d B=%d",av,bv);end
 repeat(3)begin tick();if(vld_out_dut!==0)errors=errors+1;end
end endtask
initial begin

rst_n=1; #2; rst_n=0; #1; checking=1; check(); tick(); tick(); checking=1; check(); rst_n=1; #1; check();
run_pair(0,0);for(i=0;i<8;i=i+1)begin run_pair(0,1<<i);run_pair(1<<i,0);end
run_pair(0,255);run_pair(255,0);
for(i=1;i<32;i=i+1)for(j=1;j<32;j=j+1)run_pair(i,j);
run_pair(255,1);run_pair(1,255);run_pair(255,254);run_pair(128,255);run_pair(255,255);
for(i=0;i<180;i=i+1)run_pair((rnd()%255)+1,(rnd()%255)+1);
A=251;B=1;vld_in=1;tick();vld_in=0;repeat(4)tick();reset_again();run_pair(81,27);
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
