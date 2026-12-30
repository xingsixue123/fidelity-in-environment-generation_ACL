module RefModule(input clk_in,input rst,output logic clk_out);
  logic [4:0] cnt; logic [6:0] cyc_cnt; logic odd;
  logic [4:0] div;
  always @(*) div=odd?5'd9:5'd8;
  always @(posedge clk_in or negedge rst) begin
    if(!rst) begin cnt<=0; cyc_cnt<=0; odd<=0; clk_out<=0; end
    else begin
      clk_out <= (cnt <= ((div>>2)+5'd1));
      if(cnt==div-1) begin
        cnt<=0;
        if(cyc_cnt==23) odd<=1;
        else if(cyc_cnt==86) odd<=0;
        cyc_cnt<=(cyc_cnt==86)?0:cyc_cnt+1;
      end else cnt<=cnt+1;
    end
  end
endmodule
