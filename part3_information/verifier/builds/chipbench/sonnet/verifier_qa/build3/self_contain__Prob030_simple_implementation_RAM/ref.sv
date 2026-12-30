module RefModule (
    input clk,
    input rst_n,
    input read_en,
    input write_en,
    input [7:0] read_addr,
    input [7:0] write_addr,
    input [3:0] write_data,
    output reg [3:0] read_data
);
    // 8 x 4-bit dual-port RAM, all locations initialised to 0000.
    // Synchronous write, synchronous (registered) read with enable; the asynchronous reset clears read_data only.
    // A read in the same cycle as a write to the same address returns the old contents.
    reg [3:0] mem [0:7];
    integer k;
    initial for (k = 0; k < 8; k = k + 1) mem[k] = 4'd0;

    always @(posedge clk) begin
        if (write_en) mem[write_addr[2:0]] <= write_data;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)       read_data <= 4'd0;
        else if (read_en) read_data <= mem[read_addr[2:0]];
    end
endmodule
