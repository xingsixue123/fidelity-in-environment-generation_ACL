module RefModule(input wire clk_in,
input wire rst,
output logic clk_out);
reg [6:0] cyc;reg [3:0] inperiod;wire [3:0] div_=cyc<24?8:9;always @(posedge clk_in or negedge rst) if(!rst) begin cyc<=0;inperiod<=0;clk_out<=0;end else begin clk_out<=inperiod<=((div_>>2)+1);if(inperiod==div_-1) inperiod<=0;else inperiod<=inperiod+1'b1;if(cyc==86) cyc<=0;else cyc<=cyc+1'b1;end
endmodule
