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
reg[1:0]d0,d1,d2,d3,sel;wire[1:0]mux_out_ref,mux_out_dut;RefModule r(.*,.mux_out(mux_out_ref));TopModule d(.*,.mux_out(mux_out_dut));integer i;
initial begin for(i=0;i<2000;i=i+1)begin d0=$urandom;d1=$urandom;d2=$urandom;d3=$urandom;sel=$urandom;#1;`CHECK(mux_out)end $finish;end
final $display("Mismatches: %0d in %0d samples",tb_errors,tb_samples);endmodule
