// Reference: 8 x 4 dual-port RAM, contents initially 0. Registered read (read_data holds when
// read_en=0; a read and write of the same address returns the old contents). The async active-low
// reset clears read_data only (contents after a mid-run reset are never read before rewritten).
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
    always @(posedge clk) begin
        if (write_en) mem[write_addr[2:0]] <= write_data;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)       read_data <= 4'd0;
        else if (read_en) read_data <= mem[read_addr[2:0]];
    end
endmodule
