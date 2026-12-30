module RefModule(input clk,rst_n,output reg[3:0]gray_out);reg phase;reg[3:0]binary_value;
always @(posedge clk or negedge rst_n)if(!rst_n)begin gray_out<=0;phase<=0;binary_value<=0;end else begin phase<=~phase;if(phase)begin binary_value<=binary_value+1;gray_out<=(binary_value+1)>>1^(binary_value+1);end end endmodule
