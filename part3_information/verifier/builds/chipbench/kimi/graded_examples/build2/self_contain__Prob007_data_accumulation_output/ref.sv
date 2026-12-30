module RefModule(input clk,rst_n,input[7:0]data_in,input valid_a,ready_b,output ready_a,output reg valid_b,output reg[9:0]data_out);
reg[1:0]data_cnt;assign ready_a=!valid_b|ready_b;
always @(posedge clk or negedge rst_n)if(!rst_n)begin data_cnt<=0;valid_b<=0;data_out<=0;end else begin
 if(valid_a&&ready_a)data_cnt<=(data_cnt==3)?0:data_cnt+1'b1;
 if(data_cnt==3&&valid_a&&ready_a)valid_b<=1;else if(valid_b&&ready_b)valid_b<=0;
 if(valid_a&&ready_a)begin if(data_cnt==0)data_out<=data_in;else data_out<=data_out+data_in;end
end endmodule
