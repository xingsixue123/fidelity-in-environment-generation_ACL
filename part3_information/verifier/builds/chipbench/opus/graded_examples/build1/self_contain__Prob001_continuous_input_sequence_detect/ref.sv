module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire a,
    output wire match
);
    localparam [7:0] PAT = 8'b0111_0001;

    reg [7:0] a_tem;
    reg       match_r;

    // Asynchronous active-low reset; a shifts into the LSB; match is the
    // registered compare of the PREVIOUS shift-register value (1-cycle lag).
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem   <= 8'b0;
            match_r <= 1'b0;
        end else begin
            a_tem   <= {a_tem[6:0], a};
            match_r <= (a_tem == PAT);
        end
    end

    // Shadow model of a design whose match flop is only cleared at a clock edge
    // (a_tem still reset asynchronously). Where the two models disagree (between
    // an asynchronous reset assertion and the next clock edge / reset release,
    // and before the first clock edge) match is a don't-care.
    reg match_s;
    always @(posedge clk or posedge rst_n) begin
        if (!rst_n) match_s <= 1'b0;
        else        match_s <= (a_tem == PAT);
    end

    assign match = (match_s === match_r) ? match_r : 1'bx;
endmodule
