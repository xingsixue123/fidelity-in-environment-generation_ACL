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
    localparam DEPTH = 8;

    // 8 x 4-bit memory, all zero initially and after reset.
    reg [3:0] mem [0:DEPTH-1];
    integer i;
    initial for (i = 0; i < DEPTH; i = i + 1) mem[i] = 4'd0;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < DEPTH; i = i + 1) mem[i] <= 4'd0;
            read_data <= 4'd0;
        end else begin
            // Write port (addresses outside the 8-entry array are never written by the tb)
            if (write_en && write_addr < DEPTH) mem[write_addr[2:0]] <= write_data;
            // Registered read port: old contents on a same-address read/write; holds when
            // read_en=0. Reading outside the 8 entries is unspecified -> X (don't care).
            if (read_en) read_data <= (read_addr < DEPTH) ? mem[read_addr[2:0]] : 4'bxxxx;
        end
    end
endmodule
