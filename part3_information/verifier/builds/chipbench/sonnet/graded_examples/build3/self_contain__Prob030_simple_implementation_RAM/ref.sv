// Reference model: 8 x 4-bit simple dual-port RAM, synchronous registered read, async active-low reset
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
    reg [3:0] mem [0:7];
    integer i;
    initial begin
        for (i = 0; i < 8; i = i + 1) mem[i] = 4'd0;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 8; i = i + 1) mem[i] <= 4'd0;
            read_data <= 4'd0;
        end else begin
            if (write_en) mem[write_addr[2:0]] <= write_data;
            if (read_en)  read_data <= mem[read_addr[2:0]];   // reads the contents before this edge's write
        end
    end
endmodule
