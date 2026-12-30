// Reference model: 8 x 4-bit dual-port RAM, synchronous write, registered read (read_data holds when
// read_en = 0), contents initially 0. Asynchronous active-low reset clears read_data (and here also the
// contents; whether reset clears the contents is not specified and is not tested).
// Addresses >= 8 are outside the RAM and never used by the testbench.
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
    reg [3:0] mem [0:7];
    integer i;
    initial for (i = 0; i < 8; i = i + 1) mem[i] = 4'd0;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 8; i = i + 1) mem[i] <= 4'd0;
            read_data <= 4'd0;
        end else begin
            if (write_en) mem[write_addr[2:0]] <= write_data;
            if (read_en)  read_data <= mem[read_addr[2:0]];
        end
    end
endmodule
