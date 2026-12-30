// Reference model: 8 x 4-bit RAM, synchronous write, synchronous (registered) read with read enable,
// asynchronous active-low reset clearing the read register and the contents.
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
    integer k;
    initial begin
        for (k = 0; k < 8; k = k + 1) mem[k] = 4'd0;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (k = 0; k < 8; k = k + 1) mem[k] <= 4'd0;
            read_data <= 4'd0;
        end else begin
            if (write_en) mem[write_addr[2:0]] <= write_data;
            if (read_en)  read_data <= mem[read_addr[2:0]];
        end
    end
endmodule
