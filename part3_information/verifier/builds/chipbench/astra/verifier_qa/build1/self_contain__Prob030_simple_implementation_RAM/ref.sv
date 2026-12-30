// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire read_en,
    input wire write_en,
    input wire [7:0] read_addr,
    input wire [7:0] write_addr,
    input wire [3:0] write_data,
    output logic [3:0] read_data);
reg [3:0] memory[0:7];
integer n;
initial for(n=0;n<8;n=n+1) memory[n]=0;
always @(posedge clk) if(rst_n && write_en) memory[write_addr]<=write_data;
always @(posedge clk or negedge rst_n)
 if(!rst_n) read_data<=0;
 else if(read_en) read_data<=memory[read_addr];
endmodule
