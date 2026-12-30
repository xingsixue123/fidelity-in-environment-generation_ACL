module RefModule (
    input  clk,
    input  rst_n,
    input  read_en,
    input  write_en,
    input  [7:0] read_addr,
    input  [7:0] write_addr,
    input  [3:0] write_data,
    output reg [3:0] read_data
);
    reg [3:0] mem [0:7];
    integer i;
    initial for (i = 0; i < 8; i = i + 1) mem[i] = 4'b0;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 8; i = i + 1) mem[i] <= 4'b0;
            read_data <= 4'b0;
        end else begin
            if (write_en && write_addr < 8) mem[write_addr[2:0]] <= write_data;
            if (read_en) read_data <= (read_addr < 8) ? mem[read_addr[2:0]] : 4'b0;
        end
    end
endmodule
