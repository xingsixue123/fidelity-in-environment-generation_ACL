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
reg rst_n,read_en,write_en;reg[7:0]read_addr,write_addr;reg[3:0]write_data;wire[3:0]read_data_ref,read_data_dut;
RefModule r(.*,.read_data(read_data_ref));TopModule d(.*,.read_data(read_data_dut));integer i;
initial begin rst_n=0;read_en=0;write_en=0;read_addr=0;write_addr=0;write_data=0;#1;`CHECK(read_data)repeat(2)@(posedge clk);#1 rst_n=1;
for(i=0;i<700;i=i+1)begin @(negedge clk);read_addr=$urandom_range(0,7);write_addr=$urandom_range(0,7);write_data=$urandom;read_en=$urandom;write_en=$urandom;
 if(i==250)begin rst_n=0;#1;`CHECK(read_data)end else if(i==251)rst_n=1;
 if(i>251&&i<260)begin write_en=1;read_en=0;write_addr=i-252;write_data=i;end
 @(posedge clk);#1;`CHECK(read_data)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
