// Reference: 8 x 4-bit simple dual-port RAM with synchronous (registered) read.
//  - memory initialised to 0; write at posedge when write_en
//  - read_data <= mem[read_addr] at posedge when read_en, otherwise holds
//  - async active-low reset clears read_data
// (Only the low 3 address bits are used; the testbench never uses addresses >= 8.)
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
    integer ri;
    initial begin
        for (ri = 0; ri < 8; ri = ri + 1) mem[ri] = 4'd0;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            read_data <= 4'd0;
        end else begin
            if (write_en) mem[write_addr[2:0]] <= write_data;
            if (read_en)  read_data <= mem[read_addr[2:0]];
        end
    end
endmodule
