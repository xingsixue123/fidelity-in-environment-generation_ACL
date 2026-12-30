// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst_n,
  input wire read_en,
  input wire write_en,
  input wire [7:0] read_addr,
  input wire [7:0] write_addr,
  input wire [3:0] write_data,
  output logic [3:0] read_data
);
reg [3:0] memory[0:7];integer idx;
initial for(idx=0;idx<8;idx=idx+1) memory[idx]=0;
always @(posedge clk or negedge rst_n) if(!rst_n) begin read_data<=0;for(idx=0;idx<8;idx=idx+1) memory[idx]<=0;end
else begin if(write_en && write_addr<8) memory[write_addr]<=write_data;if(read_en) read_data<=read_addr<8?memory[read_addr]:0;end
endmodule
