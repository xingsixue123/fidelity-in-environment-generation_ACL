// Reference: serial (valid/ready) to 6-bit parallel (valid-only). First bit -> data_b[0].
// ready_a: 0 in reset, 1 from the first edge after release. A bit is received at an edge with
// valid_a & ready_a. data_b/valid_b registered at the edge receiving the 6th bit. Async reset.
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
                    cnt <= 3'd0; valid_b <= 1'b1; data_b <= {data_a, sh[5:1]};
                end else cnt <= cnt + 3'd1;
            end
        end
    end
endmodule
