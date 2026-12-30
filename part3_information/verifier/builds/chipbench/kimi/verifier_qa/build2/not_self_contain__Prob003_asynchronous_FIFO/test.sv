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
reg wclk = 0;
reg rclk = 0;
always #7 wclk = ~wclk;
always #11 rclk = ~rclk;
initial begin
    #150000 $finish;
end
reg wrstn,rrstn,winc,rinc;reg[7:0]wdata;wire wfull_ref,rempty_ref,wfull_dut,rempty_dut;wire[7:0]rdata_ref,rdata_dut;
RefModule r(.*,.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));TopModule d(.*,.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
integer cycle=0;initial begin wrstn=0;rrstn=0;winc=0;rinc=0;wdata=0;#50;wrstn=1;rrstn=1;#15000;$finish;end
always @(negedge wclk)begin cycle=cycle+1;if(!wrstn)begin winc=0;wdata=0;end else begin wdata=$urandom;if(cycle<30)winc=1;else if(cycle<40)winc=0;else winc=$urandom;end end
always @(negedge rclk)if(!rrstn)rinc=0;else if(cycle<30)rinc=0;else if(cycle<60)rinc=1;else rinc=$urandom;
always @(posedge wclk or posedge rclk)begin #1;`CHECK(wfull)`CHECK(rempty)`CHECK(rdata)end
initial begin #4000;#3;wrstn=0;rrstn=0;#1;`CHECK(wfull)`CHECK(rempty)#20;wrstn=1;rrstn=1;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
