module RefModule(clk_in,rst,clk_out);
input clk_in;input rst;
output clk_out;
reg [6:0] cyc_cnt; reg [3:0] in_cnt; reg parity; reg clk_out; wire [3:0] div=parity?9:8; always @(posedge clk_in or negedge rst) if(!rst) begin cyc_cnt<=0; in_cnt<=0; parity<=0; clk_out<=0; end else begin clk_out<=in_cnt<=((div>>2)+1); if(in_cnt==div-1) begin in_cnt<=0; if(cyc_cnt==86) begin cyc_cnt<=0; parity<=0; end else if(cyc_cnt==23) begin cyc_cnt<=cyc_cnt+1'b1; parity<=1; end else cyc_cnt<=cyc_cnt+1'b1; end else in_cnt<=in_cnt+1'b1; end
endmodule
