module RefModule(input clk,rst_n,valid_in,input[23:0]data_in,output reg valid_out,output reg[127:0]data_out);reg[119:0]shift;reg[3:0]count;
always @(posedge clk or negedge rst_n)if(!rst_n)begin valid_out<=0;data_out<=0;shift<=0;count<=0;end else begin valid_out<=0;
 if(valid_in)begin shift<={shift[95:0],data_in};count<=count+1;case(count)
 5:begin data_out<={shift,data_in[23:16]};valid_out<=1;end
 10:begin data_out<={shift[111:0],data_in[23:8]};valid_out<=1;end
 15:begin data_out<={shift[103:0],data_in};valid_out<=1;end endcase end end endmodule
