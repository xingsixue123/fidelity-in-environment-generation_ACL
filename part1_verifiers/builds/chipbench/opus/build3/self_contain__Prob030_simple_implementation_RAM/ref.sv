// Reference model: 8 x 4-bit RAM, initialised to 0. Write at a rising edge with write_en; registered
// read: read_data <= mem[read_addr] at a rising edge with read_en, holds otherwise.
// Async active-low reset clears read_data. Not specified (driven 'x): addresses >= 8 (never applied),
// memory contents after a reset that follows the initial one (cleared or kept), and a read of the
// address written at the same edge when the old and new data differ.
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
    reg       first_reset_done = 1'b0;
    integer   i;
    initial for (i = 0; i < 8; i = i + 1) mem[i] = 4'd0;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (i = 0; i < 8; i = i + 1) mem[i] <= first_reset_done ? 4'bxxxx : 4'd0;
        end else if (write_en) begin
            mem[write_addr[2:0]] <= (write_addr < 8) ? write_data : 4'bxxxx;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            read_data <= 4'd0;
        end else if (read_en) begin
            if (read_addr >= 8)
                read_data <= 4'bxxxx;
            else if (write_en && write_addr == read_addr && mem[read_addr[2:0]] !== write_data)
                read_data <= 4'bxxxx;
            else
                read_data <= mem[read_addr[2:0]];
        end
    end

    // the reset at the start of the run only confirms the initial contents (all 0)
    always @(posedge rst_n) first_reset_done <= 1'b1;
endmodule
