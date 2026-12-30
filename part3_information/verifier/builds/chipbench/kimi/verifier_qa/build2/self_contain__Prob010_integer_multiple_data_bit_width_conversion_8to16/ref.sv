module RefModule(input clk,rst_n,valid_in,input[7:0]data_in,output reg valid_out,output reg[15:0]data_out);reg pending;reg[7:0]first;
always @(posedge clk or negedge rst_n)if(!rst_n)begin valid_out<=0;data_out<=0;pending<=0;first<=0;end else begin valid_out<=0;
 if(valid_in)if(!pending)begin first<=data_in;pending<=1;end else begin data_out<={first,data_in};valid_out<=1;pending<=0;end end endmodule
