`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 8 x 4-bit RAM, synchronous write, registered read (read_data holds when
// read_en=0), asynchronous reset clears read_data.
//  - contents are 0 at start; whether a later reset clears the array is not specified, so after
//    a reset every non-zero word is unknown (X) until it is written again
//  - a read of the address written at the same edge is not specified (old or new data) -> X
//  - addresses >= 8 are never applied by the testbench
module RefModule (
    input            clk,
    input            rst_n,
    input            read_en,
    input            write_en,
    input      [7:0] read_addr,
    input      [7:0] write_addr,
    input      [3:0] write_data,
    output reg [3:0] read_data
);
    reg [3:0] mem [0:7];
    integer i;
    initial for (i = 0; i < 8; i = i + 1) mem[i] = 4'd0;
    always @(negedge rst_n) begin
        for (i = 0; i < 8; i = i + 1) if (mem[i] !== 4'd0) mem[i] <= 4'bx;
    end
    always @(posedge clk) begin
        if (rst_n && write_en) mem[write_addr[2:0]] <= write_data;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) read_data <= 4'd0;
        else if (read_en) begin
            if (write_en && write_addr == read_addr) read_data <= 4'bx;
            else read_data <= mem[read_addr[2:0]];
        end
    end
endmodule
