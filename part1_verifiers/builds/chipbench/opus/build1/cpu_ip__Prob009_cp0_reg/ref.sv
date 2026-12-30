// Reference: OpenMIPS-style CP0 registers (synchronous, posedge clk).
// Interpretation (see DECISIONS.md):
//  * reset type is not specified -> every output except data_o is X (not compared) while rst = 1;
//    data_o must be 0 while rst = 1.
//  * count_o += 1 every edge unless COUNT is written; cause_o[15:10] <= int_i every edge.
//  * timer_int_o is a sticky register: set at an edge where compare_o != 0 && count_o == compare_o
//    (pre-edge values), cleared by a COMPARE write.
//  * the "specific writable bits" of CAUSE are not named by the prompt: on a CAUSE write the
//    MIPS32 software-writable bits IP[1:0] (9:8), WP (22), IV (23) become don't care (X);
//    every other CAUSE bit must stay unchanged.
//  * exceptions 1,8,a,c,d: EXL <= 1, ExcCode <= code; epc/BD updated (for codes other than 1 only
//    when EXL was 0). ERET (e): EXL <= 0. Other codes: nothing.
//  * data_o for an unmapped raddr_i is not specified -> X.
module RefModule (
    input             clk,
    input             rst,
    input             we_i,
    input      [4:0]  waddr_i,
    input      [4:0]  raddr_i,
    input      [31:0] data_i,
    input      [31:0] excepttype_i,
    input      [5:0]  int_i,
    input      [31:0] current_inst_addr_i,
    input             is_in_delayslot_i,
    output     [31:0] data_o,
    output     [31:0] count_o,
    output     [31:0] compare_o,
    output     [31:0] status_o,
    output     [31:0] cause_o,
    output     [31:0] epc_o,
    output     [31:0] config_o,
    output     [31:0] prid_o,
    output            timer_int_o
);
    localparam REG_COUNT = 5'd9, REG_COMPARE = 5'd11, REG_STATUS = 5'd12, REG_CAUSE = 5'd13,
               REG_EPC = 5'd14, REG_PRID = 5'd15, REG_CONFIG = 5'd16;
    reg [31:0] count_r, compare_r, status_r, cause_r, epc_r, config_r, prid_r;
    reg        timer_r;

    task automatic take_exc(input [4:0] code, input bit always_epc);
        begin
            if (always_epc || status_r[1] == 1'b0) begin
                if (is_in_delayslot_i) begin epc_r <= current_inst_addr_i - 32'd4; cause_r[31] <= 1'b1; end
                else                   begin epc_r <= current_inst_addr_i;          cause_r[31] <= 1'b0; end
            end
            status_r[1]  <= 1'b1;
            cause_r[6:2] <= code;
        end
    endtask

    always @(posedge clk) begin
        if (rst) begin
            count_r   <= 32'd0;
            compare_r <= 32'd0;
            status_r  <= 32'h1000_0000;
            cause_r   <= 32'd0;
            epc_r     <= 32'd0;
            config_r  <= 32'h0000_8000;
            prid_r    <= 32'h004C_0102;
            timer_r   <= 1'b0;
        end else begin
            count_r <= count_r + 32'd1;
            cause_r[15:10] <= int_i;
            if (compare_r != 32'd0 && count_r == compare_r) timer_r <= 1'b1;
            if (we_i) begin
                case (waddr_i)
                    REG_COUNT:   count_r <= data_i;
                    REG_COMPARE: begin compare_r <= data_i; timer_r <= 1'b0; end
                    REG_STATUS:  status_r <= data_i;
                    REG_EPC:     epc_r <= data_i;
                    REG_CAUSE:   begin cause_r[9:8] <= 2'bxx; cause_r[23] <= 1'bx; cause_r[22] <= 1'bx; end
                    default: ;
                endcase
            end
            case (excepttype_i)
                32'h0000_0001: take_exc(5'd0,  1'b1);
                32'h0000_0008: take_exc(5'd8,  1'b0);
                32'h0000_000a: take_exc(5'd10, 1'b0);
                32'h0000_000d: take_exc(5'd13, 1'b0);
                32'h0000_000c: take_exc(5'd12, 1'b0);
                32'h0000_000e: status_r[1] <= 1'b0;
                default: ;
            endcase
        end
    end

    reg [31:0] rd;
    always @(*) begin
        case (raddr_i)
            REG_COUNT:   rd = count_r;
            REG_COMPARE: rd = compare_r;
            REG_STATUS:  rd = status_r;
            REG_CAUSE:   rd = cause_r;
            REG_EPC:     rd = epc_r;
            REG_PRID:    rd = prid_r;
            REG_CONFIG:  rd = config_r;
            default:     rd = 32'bx;
        endcase
    end
    assign data_o      = rst ? 32'd0 : rd;
    assign count_o     = rst ? 32'bx : count_r;
    assign compare_o   = rst ? 32'bx : compare_r;
    assign status_o    = rst ? 32'bx : status_r;
    assign cause_o     = rst ? 32'bx : cause_r;
    assign epc_o       = rst ? 32'bx : epc_r;
    assign config_o    = rst ? 32'bx : config_r;
    assign prid_o      = rst ? 32'bx : prid_r;
    assign timer_int_o = rst ? 1'bx  : timer_r;
endmodule
