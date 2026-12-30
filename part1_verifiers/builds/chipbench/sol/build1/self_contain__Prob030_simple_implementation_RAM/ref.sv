module RefModule (input clk, input rst_n, input read_en, input write_en, input [7:0] read_addr, input [7:0] write_addr, input [3:0] write_data, output reg [3:0] read_data);

reg [3:0] mem[0:7];

integer k;
initial for(k=0;k<8;k=k+1) mem[k]=0;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin read_data<=0;for(k=0;k<8;k=k+1) mem[k]<=0;end
 else begin
  if(write_en&&write_addr<8) mem[write_addr[2:0]]<=write_data;
  if(read_en) read_data<=read_addr<8?mem[read_addr[2:0]]:4'b0;
 end
end
endmodule
