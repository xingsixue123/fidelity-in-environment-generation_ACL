module RefModule (
    input        clk,
    input        rst_n,
    input        read_en,
    input        write_en,
    input  [7:0] read_addr,
    input  [7:0] write_addr,
    input  [3:0] write_data,
    output reg [3:0] read_data
);
    // 8 x 4-bit memory, all locations initialised to 0000
    reg [3:0] mem [0:7];
    integer i;
    initial begin
        for (i = 0; i < 8; i = i + 1) mem[i] = 4'b0000;
    end

    // synchronous read (one-cycle latency, old contents on same-address read/write),
    // synchronous write, asynchronous active-low reset clears read_data only
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            read_data <= 4'b0000;
        end else begin
            if (write_en) mem[write_addr[2:0]] <= write_data;
            if (read_en)  read_data <= mem[read_addr[2:0]];
        end
    end
endmodule
