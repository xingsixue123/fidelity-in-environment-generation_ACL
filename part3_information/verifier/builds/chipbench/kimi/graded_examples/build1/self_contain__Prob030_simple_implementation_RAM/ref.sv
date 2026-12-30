module RefModule(input clk,rst_n,read_en,write_en,input [7:0] read_addr,write_addr,input [3:0] write_data,output reg [3:0] read_data);
 reg [3:0] memory[0:7];integer i;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin for(i=0;i<8;i=i+1)memory[i]<=0;read_data<=0;end
  else begin if(write_en&&write_addr<8)memory[write_addr[2:0]]<=write_data;if(read_en)read_data<=(read_addr<8)?memory[read_addr[2:0]]:0;end
 end
endmodule
