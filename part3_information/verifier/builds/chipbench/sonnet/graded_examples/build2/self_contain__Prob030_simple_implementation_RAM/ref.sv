// Reference model: 8 x 4-bit dual-port RAM, synchronous (registered) read, synchronous write,
// active-low ASYNCHRONOUS reset.
//  * every location is 0 after reset (and at power-up)
//  * write  : at posedge clk if write_en (addresses 0..7)
//  * read   : at posedge clk if read_en, read_data <= mem[read_addr] (value BEFORE a same-edge write);
//             read_en low -> read_data holds
//  * reset  : read_data cleared asynchronously (and the memory contents are cleared)
//  * addresses >= 8 are outside the 8-deep array (behaviour left open by the spec; the testbench never uses them
//    with an enable asserted)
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
            if (write_en && write_addr < 8) mem[write_addr[2:0]] <= write_data;
            if (read_en) read_data <= (read_addr < 8) ? mem[read_addr[2:0]] : 4'b0000;
        end
    end
endmodule
