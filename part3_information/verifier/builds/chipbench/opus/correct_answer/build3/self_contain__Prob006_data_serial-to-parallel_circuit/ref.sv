// Reference model: serial (valid/ready) to 6-bit parallel (valid only).
// ready_a rises at the first edge after reset release and stays high; a bit is received at an edge where
// valid_a = 1 and ready_a = 1; first bit -> data_b[0]. data_b/valid_b update at the edge receiving the 6th bit;
// valid_b is high for one cycle. Asynchronous active-low reset: all outputs 0, partial word discarded.
module RefModule (
    input            clk,
    input            rst_n,
    input            valid_a,
    input            data_a,
    output reg       ready_a,
    output reg       valid_b,
    output reg [5:0] data_b
);
    reg [5:0] sh;
    reg [2:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready_a <= 1'b0; valid_b <= 1'b0; data_b <= 6'd0; sh <= 6'd0; cnt <= 3'd0;
        end else begin
            ready_a <= 1'b1;
            valid_b <= 1'b0;
            if (valid_a && ready_a) begin
                sh <= {data_a, sh[5:1]};
                if (cnt == 3'd5) begin
                    data_b  <= {data_a, sh[5:1]};
                    valid_b <= 1'b1;
                    cnt     <= 3'd0;
                end else
                    cnt <= cnt + 3'd1;
            end
        end
    end
endmodule
