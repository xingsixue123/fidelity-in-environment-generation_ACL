module RefModule (input wire clk_in, input wire rst, output logic clk_out7);
logic [2:0] cnt; logic clkp,clkn; always @(posedge clk_in or negedge rst) if(!rst) begin cnt<=0;clkp<=0; end else begin cnt<=cnt==6?0:cnt+1'b1; if(cnt==3)clkp<=1; if(cnt==6)clkp<=0; end always @(negedge clk_in or negedge rst) if(!rst) clkn<=0; else begin if(cnt==3)clkn<=1; if(cnt==6)clkn<=0; end always @* clk_out7=clkp|clkn;
endmodule
