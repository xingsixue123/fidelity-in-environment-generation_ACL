`timescale 1ps/1ps
module tb;
`ifndef TB_COMPARE_SVH
`define TB_COMPARE_SVH
integer tb_errors = 0;
integer tb_samples = 0;
task automatic check64(input [63:0] ref_value, input [63:0] dut_value);
    begin
        tb_samples = tb_samples + 1;
        if (^ref_value === 1'bx) begin end
        else if (ref_value !== dut_value) begin
            if (tb_errors < 5) $display("Mismatch at %0t: ref=%h dut=%h", $time, ref_value, dut_value);
            tb_errors = tb_errors + 1;
        end
    end
endtask
`define CHECK(signal) check64({{(64-$bits(signal)){1'b0}}, signal``_ref}, {{(64-$bits(signal)){1'b0}}, signal``_dut});
`endif
reg clk = 0;
always #5 clk = ~clk;
initial begin
    repeat (5000) @(posedge clk);
    $finish;
end
reg rst_n,winc,rinc;reg[7:0]wdata;wire wfull_ref,rempty_ref,wfull_dut,rempty_dut;wire[7:0]rdata_ref,rdata_dut;
wire wfull4_ref,rempty4_ref,wfull4_dut,rempty4_dut,wfull32_ref,rempty32_ref,wfull32_dut,rempty32_dut;wire[7:0]rdata4_ref,rdata4_dut,rdata32_ref,rdata32_dut;
RefModule r(.*,.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));TopModule d(.*,.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
RefModule #(.WIDTH(8),.DEPTH(4))r4(.*,.wfull(wfull4_ref),.rempty(rempty4_ref),.rdata(rdata4_ref));TopModule #(.WIDTH(8),.DEPTH(4))d4(.*,.wfull(wfull4_dut),.rempty(rempty4_dut),.rdata(rdata4_dut));
RefModule #(.WIDTH(8),.DEPTH(32))r32(.*,.wfull(wfull32_ref),.rempty(rempty32_ref),.rdata(rdata32_ref));TopModule #(.WIDTH(8),.DEPTH(32))d32(.*,.wfull(wfull32_dut),.rempty(rempty32_dut),.rdata(rdata32_dut));
task check;begin `CHECK(wfull)`CHECK(rempty)`CHECK(rdata)`CHECK(wfull4)`CHECK(rempty4)`CHECK(rdata4)`CHECK(wfull32)`CHECK(rempty32)`CHECK(rdata32)end endtask
integer i;initial begin rst_n=0;winc=0;rinc=0;wdata=0;#2;check;repeat(2)@(posedge clk);#1 rst_n=1;
for(i=0;i<2500;i=i+1)begin @(negedge clk);wdata=$urandom;if(i<25)begin winc=1;rinc=0;end else if(i<60)begin winc=0;rinc=1;end else begin winc=$urandom;rinc=$urandom;end
 if(i==500)rst_n=0;else if(i==501)rst_n=1;@(posedge clk);#1;check;end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
