`timescale 1ns/1ps
`default_nettype wire
// Dual-port RAM, 8 x 4 bit, all contents 0000 at start, active-low ASYNCHRONOUS reset.
//   write port: on posedge clk, if write_en: mem[write_addr] <= write_data
//   read  port: SYNCHRONOUS, one-cycle latency: on posedge clk, if read_en: read_data <= mem[read_addr];
//               if read_en is low read_data holds. Async reset clears read_data to 0000.
// 'x' below marks behaviour the prompt leaves open (the testbench ignores x bits of this reference):
//   * a read and a write of the same address at the same clock edge (old data or new data)
//   * a read of an address >= 8 (depth is 8)
//   * contents of locations that were non-zero when a reset hit (a design may clear the RAM on reset or keep it)
// The testbench never writes an address >= 8.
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

    initial for (i = 0; i < 8; i = i + 1) mem[i] = 4'b0000;     // all data initialised to 0000

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            read_data <= 4'b0000;
            // contents that are already 0000 stay 0000; anything else becomes "unspecified"
            for (i = 0; i < 8; i = i + 1)
                mem[i] <= (mem[i] === 4'b0000 && !(write_en && write_addr == i)) ? 4'b0000 : 4'bxxxx;
        end else begin
            if (write_en && write_addr < 8) mem[write_addr[2:0]] <= write_data;
            if (read_en) begin
                if (read_addr >= 8)                            read_data <= 4'bxxxx;
                else if (write_en && write_addr == read_addr)  read_data <= 4'bxxxx;
                else                                           read_data <= mem[read_addr[2:0]];
            end
        end
    end
endmodule
