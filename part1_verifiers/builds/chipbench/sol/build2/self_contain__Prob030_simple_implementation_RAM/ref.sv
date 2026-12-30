module RefModule(input clk, input rst_n, input read_en, input write_en, input [7:0] read_addr, input [7:0] write_addr, input [3:0] write_data, output logic [3:0] read_data);
reg [3:0] mem [0:7];integer i;initial for(i=0;i<8;i=i+1) mem[i]=0;always @(posedge clk) if(rst_n&&write_en&&write_addr<8) mem[write_addr] <= write_data;always @(posedge clk or negedge rst_n) if(!rst_n) read_data<=0;else if(read_en) read_data<=read_addr<8?mem[read_addr]:4'bx;
endmodule
