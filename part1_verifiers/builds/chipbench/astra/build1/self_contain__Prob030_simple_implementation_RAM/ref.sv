// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire read_en,
    input wire write_en,
    input wire [8-1:0] read_addr,
    input wire [8-1:0] write_addr,
    input wire [4-1:0] write_data,
    output logic [4-1:0] read_data
);
reg [3:0] mem[0:7]; integer n;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin for(n=0;n<8;n=n+1) mem[n]<=0; read_data<=0; end
 else begin
  if(write_en && write_addr<8) mem[write_addr]<=write_data;
  if(read_en && read_addr<8) read_data<=mem[read_addr];
 end
end
endmodule
