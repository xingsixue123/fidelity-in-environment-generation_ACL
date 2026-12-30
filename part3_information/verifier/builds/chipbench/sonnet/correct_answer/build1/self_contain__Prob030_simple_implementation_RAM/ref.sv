// Reference model: 8 x 4-bit simple dual-port RAM (one write port, one registered read port),
// active-low asynchronous reset. Read: if read_en at the rising edge, read_data <= mem[read_addr] (old contents
// when read and write hit the same address); otherwise read_data holds. Reset clears read_data (and memory).
// Only addresses 0..7 are meaningful (upper address bits are ignored here; testbench never uses addresses >= 8).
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
        for (i = 0; i < 8; i = i + 1) mem[i] = 4'b0000;
        read_data = 4'b0000;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 8; i = i + 1) mem[i] <= 4'b0000;
            read_data <= 4'b0000;
        end else begin
            if (write_en) mem[write_addr[2:0]] <= write_data;
            if (read_en)  read_data <= mem[read_addr[2:0]];
        end
    end
endmodule
