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
    // 8 x 4 dual-port RAM, registered read (1-cycle latency, holds when read_en=0)
    reg [3:0] mem [0:7];
    integer i;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 8; i = i + 1) mem[i] <= 4'd0;
            read_data <= 4'd0;
        end else begin
            if (write_en && write_addr < 8) mem[write_addr[2:0]] <= write_data;
            if (read_en) read_data <= (read_addr < 8) ? mem[read_addr[2:0]] : 4'd0;
        end
    end
endmodule
