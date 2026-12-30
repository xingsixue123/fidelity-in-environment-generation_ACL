module RefModule(input clk,rst_n,read_en,write_en,input[7:0]read_addr,write_addr,input[3:0]write_data,output reg[3:0]read_data);
reg[3:0]mem[0:7];integer i;initial for(i=0;i<8;i=i+1)mem[i]=0;
always @(posedge clk or negedge rst_n)if(!rst_n)begin for(i=0;i<8;i=i+1)mem[i]<=0;read_data<=0;end
else begin if(write_en)mem[write_addr[2:0]]<=write_data;if(read_en)read_data<=mem[read_addr[2:0]];end endmodule
