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
reg[3:0]A_in,B_in;reg C_1;wire[3:0]S_ref,S_dut;wire CO_ref,CO_dut;RefModule r(.*,.S(S_ref),.CO(CO_ref));TopModule d(.*,.S(S_dut),.CO(CO_dut));integer i;
initial begin for(i=0;i<512;i=i+1)begin A_in=i[8:5];B_in=i[4:1];C_1=i[0];#1;`CHECK(S)`CHECK(CO)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
