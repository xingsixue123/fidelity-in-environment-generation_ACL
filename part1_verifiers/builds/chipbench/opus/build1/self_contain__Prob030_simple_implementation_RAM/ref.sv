// Reference: 8 x 4-bit dual-port RAM, initialised to 0. Synchronous write (write_en) and
// registered read (read_en; read_data holds otherwise). Asynchronous active-low reset clears
// read_data. Not specified (=> X, not compared): RAM contents after a reset that happens after
// time 0 (reset may or may not clear the array), and the read result when the same address is
// written and read at the same edge. Addresses >= 8 are never driven.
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
    reg seen_run;   // a clock edge out of reset has occurred
    initial begin
        for (i = 0; i < 8; i = i + 1) mem[i] = 4'd0;
        seen_run = 1'b0;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            read_data <= 4'd0;
            if (seen_run) for (i = 0; i < 8; i = i + 1) mem[i] <= 4'bx;
        end else begin
            seen_run <= 1'b1;
            if (write_en) mem[write_addr[2:0]] <= write_data;
            if (read_en) begin
                if (write_en && write_addr[2:0] == read_addr[2:0]) read_data <= 4'bx;
                else read_data <= mem[read_addr[2:0]];
            end
        end
    end
endmodule
