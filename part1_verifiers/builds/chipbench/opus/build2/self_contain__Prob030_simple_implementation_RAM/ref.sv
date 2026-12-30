`timescale 1 ps/1 ps
// Reference: 8 x 4-bit dual-port RAM, all words 0 after reset; synchronous write; synchronous
// (registered) read: read_data <= mem[read_addr] at an edge with read_en=1, holds otherwise.
// Asynchronous active-low reset clears read_data (and the memory).
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       read_en,
    input  wire       write_en,
    input  wire [7:0] read_addr,
    input  wire [7:0] write_addr,
    input  wire [3:0] write_data,
    output reg  [3:0] read_data
);
    reg [3:0] mem [0:7];
    integer i;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 8; i = i + 1) mem[i] <= 4'd0;
        end else if (write_en) begin
            mem[write_addr[2:0]] <= write_data;
        end
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)       read_data <= 4'd0;
        else if (read_en) read_data <= mem[read_addr[2:0]];
    end
endmodule
