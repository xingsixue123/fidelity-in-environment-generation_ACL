`timescale 1 ps/1 ps
// Reference: serial -> 6-bit parallel. A bit is received at a rising edge with
// valid_a && ready_a; the first bit goes to data_b[0]. The edge receiving the 6th bit loads
// data_b and sets valid_b for one cycle. ready_a: 0 in reset, 1 from the first edge after
// release. Asynchronous active-low reset clears everything (partial word discarded).
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       valid_a,
    input  wire       data_a,
    output reg        ready_a,
    output reg        valid_b,
    output reg  [5:0] data_b
);
    reg [5:0] shreg;
    reg [2:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0; valid_b <= 1'b0; data_b <= 6'd0; shreg <= 6'd0; cnt <= 3'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                shreg <= {data_a, shreg[5:1]};
                if (cnt == 3'd5) begin
                    cnt     <= 3'd0;
                    valid_b <= 1'b1;
                    data_b  <= {data_a, shreg[5:1]};
                end else
                    cnt <= cnt + 3'd1;
            end
        end
    end
endmodule
