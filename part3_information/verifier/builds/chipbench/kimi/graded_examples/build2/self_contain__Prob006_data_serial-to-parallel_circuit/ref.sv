module RefModule(input clk,rst_n,valid_a,data_a,output reg ready_a,valid_b,output reg[5:0]data_b);
reg[5:0]data_r;reg[2:0]cnt;
always @(posedge clk or negedge rst_n)if(!rst_n)begin cnt<=0;data_r<=0;data_b<=0;valid_b<=0;ready_a<=0;end else begin
 ready_a<=1;cnt<=(~ready_a||~valid_a)?cnt:((cnt==5)?0:cnt+1'b1);
 if(ready_a&&valid_a)data_r<={data_a,data_r[5:1]};
 if(cnt==5&&valid_a)data_b<={data_a,data_r[5:1]};valid_b<=(cnt==5&&valid_a);
end endmodule
