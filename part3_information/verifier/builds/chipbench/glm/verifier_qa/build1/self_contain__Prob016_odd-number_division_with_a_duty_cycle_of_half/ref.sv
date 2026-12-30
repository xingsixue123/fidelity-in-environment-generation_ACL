module RefModule(input clk_in,input rst,output clk_out7);
  logic [2:0] cnt; logic clkp,clkn;
  always @(posedge clk_in or negedge rst) begin
    if(!rst) begin cnt<=0; clkp<=0; clkn<=0; end
    else begin
      if(cnt==6) begin clkp<=0; clkn<=0; cnt<=0; end
      else cnt<=cnt+1;
    end
  end
  always @(negedge clk_in) if(rst && cnt==3) begin clkp<=1; clkn<=1; end
  assign clk_out7=clkp|clkn;
endmodule
