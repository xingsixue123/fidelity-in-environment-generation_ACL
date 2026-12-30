// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire read_en,
    input wire write_en,
    input wire [7:0] read_addr,
    input wire [7:0] write_addr,
    input wire [3:0] write_data,
    output logic [3:0] read_data);
reg [3:0] memory [0:7];integer ix;
initial for(ix=0;ix<8;ix=ix+1)memory[ix]=0;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin read_data<=0;for(ix=0;ix<8;ix=ix+1)memory[ix]<=0; end
  else begin if(write_en && write_addr<8)memory[write_addr]<=write_data;
if(read_en)read_data<=(read_addr<8)?memory[read_addr]:4'bx; end
end
endmodule
