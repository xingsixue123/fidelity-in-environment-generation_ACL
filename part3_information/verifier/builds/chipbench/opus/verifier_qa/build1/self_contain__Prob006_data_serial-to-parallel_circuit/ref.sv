// Reference: serial-to-parallel (6 bits, first bit -> data_b[0]). A bit is received at an edge with
// valid_a=1 and ready_a=1. ready_a is registered (0 in reset, 1 from the first edge after release).
// data_b changes only at the edge receiving the 6th bit; valid_b is high for the following cycle.
// Async active-low reset clears all outputs and the partial word.
module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [2:0] cnt;
    reg [5:0] sh;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0;
            valid_b <= 1'b0;
            data_b  <= 6'd0;
            cnt     <= 3'd0;
            sh      <= 6'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                sh <= {data_a, sh[5:1]};
                if (cnt == 3'd5) begin
                    cnt     <= 3'd0;
                    valid_b <= 1'b1;
                    data_b  <= {data_a, sh[5:1]};
                end else begin
                    cnt <= cnt + 3'd1;
                end
            end
        end
    end
endmodule
