module RefModule(input clk_in,rst,output clk_out);reg[3:0]clk_cnt;reg[6:0]cyc_cnt;reg div_flag,clk_out_r;
always @(posedge clk_in or negedge rst)if(!rst)begin clk_cnt<=0;cyc_cnt<=0;div_flag<=0;clk_out_r<=0;end else begin
 if(!div_flag)clk_cnt<=(clk_cnt==7)?0:clk_cnt+1'b1;else clk_cnt<=(clk_cnt==8)?0:clk_cnt+1'b1;
 cyc_cnt<=(cyc_cnt==86)?0:cyc_cnt+1'b1;
 div_flag<=(cyc_cnt==86||cyc_cnt==25)?~div_flag:div_flag;
 if(!div_flag)clk_out_r<=(clk_cnt<=3);else clk_out_r<=(clk_cnt<=3);
end assign clk_out=clk_out_r;endmodule
