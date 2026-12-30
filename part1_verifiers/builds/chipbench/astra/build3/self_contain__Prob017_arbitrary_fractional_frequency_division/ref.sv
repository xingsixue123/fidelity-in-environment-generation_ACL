module RefModule(
    input wire clk_in,
    input wire rst,
    output logic clk_out
);
parameter M_N=8'd87, c89=8'd24, div_e=5'd8, div_o=5'd9;
integer cyc_cnt,period_cnt;reg odd_period;
wire [4:0] divisor=odd_period?div_o:div_e;
always @(posedge clk_in or negedge rst)
if(!rst) begin cyc_cnt<=0;period_cnt<=0;odd_period<=0;clk_out<=0;end
else begin
clk_out<=period_cnt<=((divisor>>2)+1);
period_cnt<=period_cnt==divisor-1?0:period_cnt+1;
cyc_cnt<=cyc_cnt==M_N-1?0:cyc_cnt+1;
if(cyc_cnt==c89-1 || cyc_cnt==M_N-1) odd_period<=~odd_period;
end
endmodule
